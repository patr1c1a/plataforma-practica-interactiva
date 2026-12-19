import unittest
from unittest.mock import patch
import re
import itertools

try:
    from fastapi.testclient import TestClient
    from web.app.routers import exercises as exercises_router_module
    from web.main import app
    HAS_FASTAPI_STACK = True
except ModuleNotFoundError:
    HAS_FASTAPI_STACK = False


@unittest.skipUnless(HAS_FASTAPI_STACK, "fastapi stack is not installed")
class TestWebRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def setUp(self) -> None:
        exercises_router_module._reset_run_guards_for_tests()

    def test_health_endpoint(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_security_headers_are_present(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(response.headers.get("x-frame-options"), "DENY")
        self.assertEqual(
            response.headers.get("referrer-policy"),
            "strict-origin-when-cross-origin",
        )
        self.assertIn(
            "frame-ancestors 'none'",
            response.headers.get("content-security-policy", ""),
        )
        self.assertIn(
            "form-action 'self'",
            response.headers.get("content-security-policy", ""),
        )

    def test_external_assets_use_sri(self) -> None:
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            'src="https://unpkg.com/htmx.org@1.9.12"',
            response.text,
        )
        self.assertIn(
            'src="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.16/codemirror.min.js"',
            response.text,
        )
        self.assertIn(
            'href="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.16/codemirror.min.css"',
            response.text,
        )
        self.assertGreaterEqual(response.text.count('integrity="sha384-'), 5)
        self.assertGreaterEqual(response.text.count('crossorigin="anonymous"'), 5)

    def test_target_blank_links_include_noopener_noreferrer(self) -> None:
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        target_blank_links = re.findall(r"<a[^>]*target=\"_blank\"[^>]*>", response.text)

        self.assertGreaterEqual(len(target_blank_links), 1)
        for link_tag in target_blank_links:
            self.assertIn('rel="noopener noreferrer"', link_tag)

    def test_exercises_list_endpoint(self) -> None:
        response = self.client.get("/exercises")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Resolver ejercicio", response.text)

    def test_exercise_detail_endpoint(self) -> None:
        response = self.client.get("/exercises/numeros/menor")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Ejercicio", response.text)

    def test_category_not_found_returns_404(self) -> None:
        response = self.client.get("/exercises/categoria_inexistente")

        self.assertEqual(response.status_code, 404)
        self.assertIn("Categoria no encontrada", response.text)

    def test_function_not_found_returns_404(self) -> None:
        response = self.client.get("/exercises/numeros/funcion_inexistente")

        self.assertEqual(response.status_code, 404)
        self.assertIn("Funcion no encontrada", response.text)

    @patch("web.app.routers.exercises.run_tests")
    def test_run_exercise_endpoint_renders_result_fragment(self, run_tests_mock) -> None:
        run_tests_mock.return_value = {
            "status": "pass",
            "failed_cases": [],
            "raw_output": "ok",
        }

        response = self.client.post(
            "/exercises/numeros/menor/run",
            data={"code": "def menor(numero1, numero2): return numero1"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('data-status="pass"', response.text)

    @patch("web.app.routers.exercises.run_tests")
    def test_syntax_error_hides_explainer_controls_when_daily_quota_is_unavailable(
        self, run_tests_mock
    ) -> None:
        run_tests_mock.return_value = {
            "status": "syntax_error",
            "failed_cases": [],
            "raw_output": "SyntaxError: invalid syntax",
        }

        with patch.object(
            exercises_router_module,
            "get_error_explainer_quota_status",
            return_value={"exhausted": True},
            create=True,
        ):
            response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(:"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("El servicio de explicación no está disponible por hoy.", response.text)
        self.assertNotIn('type="checkbox"', response.text)
        self.assertNotIn("Explain this error", response.text)

    @patch("web.app.routers.exercises.run_tests")
    def test_syntax_error_hides_explainer_when_quota_status_cannot_be_checked(
        self, run_tests_mock
    ) -> None:
        run_tests_mock.return_value = {
            "status": "syntax_error",
            "failed_cases": [],
            "raw_output": "SyntaxError: invalid syntax",
        }

        with patch.object(
            exercises_router_module,
            "get_error_explainer_quota_status",
            side_effect=RuntimeError("quota service unavailable"),
            create=True,
        ):
            response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(:"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('type="checkbox"', response.text)
        self.assertNotIn("Explain this error", response.text)

    @patch("web.app.routers.exercises.run_tests")
    def test_run_exercise_endpoint_rate_limit_returns_429(self, run_tests_mock) -> None:
        run_tests_mock.return_value = {
            "status": "pass",
            "failed_cases": [],
            "raw_output": "ok",
        }

        with patch.object(exercises_router_module, "RUN_RATE_LIMIT_MAX_REQUESTS", 1):
            first_response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(numero1, numero2): return numero1"},
                headers={"x-forwarded-for": "203.0.113.10"},
            )
            second_response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(numero1, numero2): return numero1"},
                headers={"x-forwarded-for": "203.0.113.10"},
            )

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 429)

    @patch("web.app.routers.exercises.run_tests")
    def test_run_exercise_endpoint_rate_limit_renders_result_fragment_for_htmx(self, run_tests_mock) -> None:
        run_tests_mock.return_value = {
            "status": "pass",
            "failed_cases": [],
            "raw_output": "ok",
        }

        with patch.object(exercises_router_module, "RUN_RATE_LIMIT_MAX_REQUESTS", 1):
            first_response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(numero1, numero2): return numero1"},
                headers={"hx-request": "true"},
            )
            second_response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(numero1, numero2): return numero1"},
                headers={"hx-request": "true"},
            )

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)
        self.assertIn('data-status="error"', second_response.text)
        self.assertIn(
            "Demasiados intentos de ejecución seguidos. Reintenta en unos segundos.",
            second_response.text,
        )

    @patch("web.app.routers.exercises.run_tests")
    def test_run_exercise_endpoint_cooldown_returns_429_before_rate_limit(self, run_tests_mock) -> None:
        run_tests_mock.return_value = {
            "status": "pass",
            "failed_cases": [],
            "raw_output": "ok",
        }

        with patch.object(exercises_router_module, "RUN_COOLDOWN_SECONDS", 5):
            first_response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(numero1, numero2): return numero1"},
                headers={"x-forwarded-for": "203.0.113.10"},
            )
            second_response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(numero1, numero2): return numero1"},
                headers={"x-forwarded-for": "203.0.113.10"},
            )

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 429)
        self.assertIn(
            "Demasiados intentos de ejecución seguidos. Reintenta en unos segundos.",
            second_response.text,
        )
        self.assertEqual(run_tests_mock.call_count, 1)

    def test_cooldown_rejection_does_not_consume_rate_limit_budget(self) -> None:
        monotonic_values = itertools.chain([100.0, 101.0, 106.0], itertools.repeat(107.0))
        with (
            patch.object(exercises_router_module, "RUN_COOLDOWN_SECONDS", 5),
            patch.object(exercises_router_module, "RUN_RATE_LIMIT_MAX_REQUESTS", 2),
            patch("web.app.routers.exercises.time.monotonic", side_effect=lambda: next(monotonic_values)),
        ):
            first_allowed, first_status, _ = exercises_router_module._try_start_execution(
                "client-1"
            )
            exercises_router_module._finish_execution()
            second_allowed, second_status, second_message = (
                exercises_router_module._try_start_execution("client-1")
            )
            third_allowed, third_status, _ = exercises_router_module._try_start_execution(
                "client-1"
            )
            exercises_router_module._finish_execution()

        self.assertTrue(first_allowed)
        self.assertEqual(first_status, 200)
        self.assertFalse(second_allowed)
        self.assertEqual(second_status, 429)
        self.assertIn(
            "Demasiados intentos de ejecución seguidos. Reintenta en unos segundos.",
            second_message or "",
        )
        self.assertTrue(third_allowed)
        self.assertEqual(third_status, 200)

    @patch("web.app.routers.exercises.run_tests")
    def test_run_exercise_endpoint_rejects_oversized_body_with_413(self, run_tests_mock) -> None:
        oversized_code = "a" * 70000

        response = self.client.post(
            "/exercises/numeros/menor/run",
            data={"code": oversized_code},
        )

        self.assertEqual(response.status_code, 413)
        run_tests_mock.assert_not_called()

    @patch("web.app.routers.exercises.run_tests")
    def test_run_exercise_endpoint_rejects_oversized_body_with_fragment_for_htmx(self, run_tests_mock) -> None:
        oversized_code = "a" * 70000

        response = self.client.post(
            "/exercises/numeros/menor/run",
            data={"code": oversized_code},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('data-status="error"', response.text)
        self.assertIn("demasiado grande", response.text)
        run_tests_mock.assert_not_called()

    @patch("web.app.routers.exercises.run_tests")
    def test_run_exercise_endpoint_can_be_disabled_via_env_toggle(self, run_tests_mock) -> None:
        with patch.object(exercises_router_module, "EXECUTION_ENABLED", False):
            response = self.client.post(
                "/exercises/numeros/menor/run",
                data={"code": "def menor(numero1, numero2): return numero1"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("temporalmente deshabilitada", response.text)
        run_tests_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
